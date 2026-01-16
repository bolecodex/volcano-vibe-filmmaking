# -*- coding: utf-8 -*-
"""
🧪 TTS Agent 快速测试脚本

测试各个环节的执行情况和数据存储（不包含 LLM 调用的长时间测试）

运行方法:
    python scripts/test_tts_agent_quick.py
"""

import os
import sys
import json
import asyncio
import traceback
from datetime import datetime
from pathlib import Path
from typing import Dict, Any, List

# 添加项目根目录到路径
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

# 禁用 LangSmith
os.environ.setdefault("LANGCHAIN_TRACING_V2", "false")
os.environ.setdefault("LANGSMITH_TRACING", "false")


class TestResult:
    def __init__(self):
        self.tests = []
        self.start_time = datetime.now()
    
    def add(self, name: str, passed: bool, details: str = "", data: Dict = None):
        self.tests.append({
            "name": name,
            "passed": passed,
            "details": details,
            "data": data or {},
        })
        status = "✅" if passed else "❌"
        print(f"{status} {name}: {details}")
    
    def summary(self):
        passed = sum(1 for t in self.tests if t["passed"])
        failed = len(self.tests) - passed
        print(f"\n{'='*60}")
        print(f"📊 测试摘要: {passed} 通过, {failed} 失败")
        print(f"{'='*60}")
        
        if failed > 0:
            print("\n❌ 失败的测试:")
            for t in self.tests:
                if not t["passed"]:
                    print(f"   - {t['name']}: {t['details']}")
        
        return passed, failed
    
    def generate_report(self) -> str:
        passed = sum(1 for t in self.tests if t["passed"])
        failed = len(self.tests) - passed
        
        report = f"""# TTS Agent 测试报告

**测试时间**: {self.start_time.strftime('%Y-%m-%d %H:%M:%S')}
**测试总数**: {len(self.tests)}
**通过**: {passed} ✅
**失败**: {failed} ❌
**成功率**: {(passed / len(self.tests) * 100) if self.tests else 0:.1f}%

---

## 测试结果汇总

| 测试项 | 状态 | 说明 |
|-------|------|------|
"""
        for t in self.tests:
            status = "✅" if t["passed"] else "❌"
            report += f"| {t['name']} | {status} | {t['details'][:50]} |\n"
        
        report += "\n---\n\n## 详细测试结果\n\n"
        
        for i, t in enumerate(self.tests, 1):
            status = "✅" if t["passed"] else "❌"
            report += f"### {i}. {t['name']} {status}\n\n"
            report += f"**结果**: {t['details']}\n\n"
            
            if t.get("data"):
                report += "**数据存储**:\n```json\n"
                report += json.dumps(t["data"], ensure_ascii=False, indent=2)[:1000]
                report += "\n```\n\n"
        
        return report


def test_imports(results: TestResult):
    """测试模块导入"""
    print("\n🧪 测试 1: 模块导入")
    print("-" * 40)
    
    try:
        from agents.tts_agent import InputType, SessionStatus, DialogueItem, VoiceMapping
        results.add("数据模型导入", True, "InputType, SessionStatus, DialogueItem, VoiceMapping")
    except Exception as e:
        results.add("数据模型导入", False, str(e))
    
    try:
        from agents.tts_agent import ALL_VOICES, get_voice_by_id, recommend_voice
        results.add("模板函数导入", True, f"ALL_VOICES: {len(ALL_VOICES)} 个音色")
    except Exception as e:
        results.add("模板函数导入", False, str(e))
    
    try:
        from agents.tts_agent import DialogueAnalyzerAgent, VoiceMatcherAgent
        results.add("Agent 类导入", True, "DialogueAnalyzerAgent, VoiceMatcherAgent")
    except Exception as e:
        results.add("Agent 类导入", False, str(e))
    
    try:
        from agents.tts_agent import TTSPipelineController, create_tts_pipeline
        results.add("控制器导入", True, "TTSPipelineController, create_tts_pipeline")
    except Exception as e:
        results.add("控制器导入", False, str(e))
    
    try:
        from agents.tts_agent import tts_preview, tts_synthesize, audio_merge, get_voice_list
        results.add("工具导入", True, "tts_preview, tts_synthesize, audio_merge, get_voice_list")
    except Exception as e:
        results.add("工具导入", False, str(e))


def test_data_models(results: TestResult):
    """测试数据模型"""
    print("\n🧪 测试 2: 数据模型")
    print("-" * 40)
    
    try:
        from agents.tts_agent import DialogueItem, VoiceMapping, TTSSession, SessionStatus
        
        # DialogueItem
        item = DialogueItem(
            index=1,
            character="面试官",
            text="请介绍一下你自己。",
            instruction="[#正式语气]",
        )
        item_dict = item.to_dict()
        assert item_dict["character"] == "面试官"
        
        item2 = DialogueItem.from_dict(item_dict)
        assert item2.text == item.text
        
        full_text = item.get_full_text()
        assert "[#正式语气]" in full_text
        
        results.add("DialogueItem 创建/序列化", True, f"角色={item.character}", {"item": item_dict})
        
    except Exception as e:
        results.add("DialogueItem 创建/序列化", False, str(e))
    
    try:
        # VoiceMapping
        mapping = VoiceMapping(
            character="面试官",
            voice_id="zh_male_m191_uranus_bigtts",
            voice_name="云舟 2.0",
            reason="适合严肃的中年男性",
        )
        mapping_dict = mapping.to_dict()
        
        mapping2 = VoiceMapping.from_dict(mapping_dict)
        assert mapping2.voice_id == mapping.voice_id
        
        results.add("VoiceMapping 创建/序列化", True, f"{mapping.character}->{mapping.voice_name}", {"mapping": mapping_dict})
        
    except Exception as e:
        results.add("VoiceMapping 创建/序列化", False, str(e))
    
    try:
        # TTSSession
        session = TTSSession(session_id="test_001")
        session.update_status(SessionStatus.ANALYZING)
        assert session.status == SessionStatus.ANALYZING
        
        session_dict = session.to_dict()
        assert "session_id" in session_dict
        
        results.add("TTSSession 状态管理", True, f"状态={session.status.value}", {"session": session_dict})
        
    except Exception as e:
        results.add("TTSSession 状态管理", False, str(e))


def test_voice_templates(results: TestResult):
    """测试音色模板"""
    print("\n🧪 测试 3: 音色模板")
    print("-" * 40)
    
    try:
        from agents.tts_agent import ALL_VOICES, get_voice_by_id, get_voice_by_name
        
        # 测试音色数量
        assert len(ALL_VOICES) > 0
        results.add("音色数据库", True, f"共 {len(ALL_VOICES)} 个音色")
        
    except Exception as e:
        results.add("音色数据库", False, str(e))
    
    try:
        from agents.tts_agent import get_voice_by_id
        
        voice = get_voice_by_id("zh_female_vv_uranus_bigtts")
        assert voice is not None
        assert voice["name"] == "Vivi 2.0"
        
        results.add("get_voice_by_id", True, f"找到 {voice['name']}", {"voice": voice})
        
    except Exception as e:
        results.add("get_voice_by_id", False, str(e))
    
    try:
        from agents.tts_agent import get_voices_by_gender
        
        female = get_voices_by_gender("female")
        male = get_voices_by_gender("male")
        
        assert len(female) > 0
        assert len(male) > 0
        
        results.add("get_voices_by_gender", True, f"女声{len(female)}个, 男声{len(male)}个")
        
    except Exception as e:
        results.add("get_voices_by_gender", False, str(e))
    
    try:
        from agents.tts_agent import recommend_voice
        
        rec = recommend_voice("female", age_group="青年", personality="温柔")
        assert len(rec) > 0
        
        results.add("recommend_voice", True, f"推荐: {[v['name'] for v in rec[:2]]}")
        
    except Exception as e:
        results.add("recommend_voice", False, str(e))


def test_pipeline_controller(results: TestResult):
    """测试流水线控制器（不涉及 LLM）"""
    print("\n🧪 测试 4: 流水线控制器")
    print("-" * 40)
    
    try:
        from agents.tts_agent import TTSPipelineController, SessionStatus
        
        pipeline = TTSPipelineController()
        assert pipeline.session_id is not None
        assert pipeline.status == SessionStatus.CREATED
        
        results.add("控制器初始化", True, f"session_id={pipeline.session_id[:8]}...")
        
    except Exception as e:
        results.add("控制器初始化", False, str(e))
    
    try:
        from agents.tts_agent import create_tts_pipeline, SessionStatus
        
        pipeline = create_tts_pipeline()
        
        # 测试 stage1_update（手动设置对话列表）
        dialogue_list = [
            {"index": 1, "character": "A", "text": "你好", "instruction": "[#开心]"},
            {"index": 2, "character": "B", "text": "你好呀", "instruction": "[#温柔]"},
        ]
        result = pipeline.stage1_update(dialogue_list)
        
        assert result["success"]
        assert len(pipeline.dialogue_list) == 2
        assert pipeline.status == SessionStatus.DIALOGUE_READY
        
        results.add("stage1_update 数据存储", True, f"存储 {len(pipeline.dialogue_list)} 条对话", {
            "dialogue_list": pipeline.dialogue_list,
            "status": pipeline.status.value,
        })
        
    except Exception as e:
        results.add("stage1_update 数据存储", False, str(e))
    
    try:
        from agents.tts_agent import create_tts_pipeline, SessionStatus
        
        pipeline = create_tts_pipeline()
        pipeline.stage1_update([
            {"index": 1, "character": "A", "text": "你好", "instruction": ""},
        ])
        
        # 测试 stage2_update（手动设置音色映射）
        voice_mapping = [
            {"character": "A", "voice_id": "zh_male_m191_uranus_bigtts", "voice_name": "云舟 2.0"},
        ]
        result = pipeline.stage2_update(voice_mapping)
        
        assert result["success"]
        assert len(pipeline.voice_mapping) == 1
        assert pipeline.status == SessionStatus.VOICE_READY
        
        results.add("stage2_update 数据存储", True, f"存储 {len(pipeline.voice_mapping)} 个映射", {
            "voice_mapping": pipeline.voice_mapping,
            "status": pipeline.status.value,
        })
        
    except Exception as e:
        results.add("stage2_update 数据存储", False, str(e))
    
    try:
        from agents.tts_agent import create_tts_pipeline, SessionStatus
        
        pipeline = create_tts_pipeline()
        pipeline.stage1_update([{"index": 1, "character": "A", "text": "你好"}])
        pipeline.stage2_update([{"character": "A", "voice_id": "v1", "voice_name": "测试"}])
        
        # 测试更换音色
        result = pipeline.stage2_change_voice("A", "v2", "新音色")
        
        assert result["success"]
        assert pipeline.voice_mapping[0]["voice_id"] == "v2"
        
        results.add("stage2_change_voice", True, "音色更换成功")
        
    except Exception as e:
        results.add("stage2_change_voice", False, str(e))
    
    try:
        from agents.tts_agent import create_tts_pipeline, SessionStatus
        
        pipeline = create_tts_pipeline()
        pipeline.user_input = "测试输入"
        pipeline.input_type = "topic"
        pipeline.stage1_update([{"index": 1, "character": "A", "text": "你好"}])
        pipeline.stage2_update([{"character": "A", "voice_id": "v1"}])
        
        # 测试会话信息
        info = pipeline.get_session_info()
        assert "session_id" in info
        assert "status" in info
        assert info["dialogue_count"] == 1
        
        # 测试完整数据导出
        data = pipeline.to_dict()
        assert "dialogue_list" in data
        assert "voice_mapping" in data
        
        results.add("get_session_info/to_dict", True, "数据导出完整", {
            "session_info": info,
        })
        
    except Exception as e:
        results.add("get_session_info/to_dict", False, str(e))
    
    try:
        from agents.tts_agent import create_tts_pipeline, SessionStatus
        
        pipeline = create_tts_pipeline()
        pipeline.stage1_update([{"index": 1, "character": "A", "text": "你好"}])
        pipeline.stage2_update([{"character": "A", "voice_id": "v1"}])
        pipeline.audio_files = ["/tmp/test.mp3"]
        pipeline.merged_audio = "/tmp/merged.mp3"
        
        # 测试重置
        pipeline.reset()
        
        assert pipeline.status == SessionStatus.CREATED
        assert len(pipeline.dialogue_list) == 0
        assert len(pipeline.voice_mapping) == 0
        assert len(pipeline.audio_files) == 0
        assert pipeline.merged_audio is None
        
        results.add("pipeline.reset()", True, "重置成功，所有数据已清空")
        
    except Exception as e:
        results.add("pipeline.reset()", False, str(e))


def test_tts_tools(results: TestResult):
    """测试 TTS 工具（不涉及网络调用）"""
    print("\n🧪 测试 5: TTS 工具")
    print("-" * 40)
    
    try:
        from agents.tts_agent import get_voice_list
        
        result = get_voice_list.invoke({"gender": "female", "limit": 5})
        
        assert result["success"]
        assert len(result["voices"]) <= 5
        
        results.add("get_voice_list 工具", True, f"返回 {len(result['voices'])} 个音色")
        
    except Exception as e:
        results.add("get_voice_list 工具", False, str(e))
    
    try:
        from agents.tts_agent import get_voice_list
        
        # 测试按类别筛选
        result = get_voice_list.invoke({"category": "2.0通用", "limit": 10})
        
        assert result["success"]
        for v in result["voices"]:
            assert v["category"] == "2.0通用"
        
        results.add("get_voice_list 筛选", True, f"2.0通用音色: {len(result['voices'])} 个")
        
    except Exception as e:
        results.add("get_voice_list 筛选", False, str(e))


def test_state_machine(results: TestResult):
    """测试状态机流转"""
    print("\n🧪 测试 6: 状态机流转")
    print("-" * 40)
    
    try:
        from agents.tts_agent import SessionStatus
        
        # 验证所有状态值
        states = [
            SessionStatus.CREATED,
            SessionStatus.ANALYZING,
            SessionStatus.DIALOGUE_READY,
            SessionStatus.MATCHING,
            SessionStatus.VOICE_READY,
            SessionStatus.SYNTHESIZING,
            SessionStatus.COMPLETED,
            SessionStatus.ERROR,
        ]
        
        state_values = [s.value for s in states]
        assert len(set(state_values)) == len(states)  # 确保值唯一
        
        results.add("SessionStatus 枚举", True, f"共 {len(states)} 个状态")
        
    except Exception as e:
        results.add("SessionStatus 枚举", False, str(e))
    
    try:
        from agents.tts_agent import create_tts_pipeline, SessionStatus
        
        pipeline = create_tts_pipeline()
        
        # 模拟状态流转
        states_flow = []
        
        # CREATED -> DIALOGUE_READY
        states_flow.append(pipeline.status.value)
        pipeline.stage1_update([{"index": 1, "character": "A", "text": "test"}])
        states_flow.append(pipeline.status.value)
        
        # DIALOGUE_READY -> VOICE_READY
        pipeline.stage2_update([{"character": "A", "voice_id": "v1"}])
        states_flow.append(pipeline.status.value)
        
        expected = ["created", "dialogue_ready", "voice_ready"]
        assert states_flow == expected
        
        results.add("状态流转验证", True, f"流转: {' -> '.join(states_flow)}")
        
    except Exception as e:
        results.add("状态流转验证", False, str(e))


def test_command_line(results: TestResult):
    """测试命令行"""
    print("\n🧪 测试 7: 命令行入口")
    print("-" * 40)
    
    try:
        import subprocess
        
        result = subprocess.run(
            [sys.executable, "-m", "agents.tts_agent", "--test"],
            capture_output=True,
            text=True,
            timeout=10,
            cwd=str(project_root),
        )
        
        if result.returncode == 0:
            results.add("--test 命令", True, "执行成功")
        else:
            results.add("--test 命令", False, f"退出码: {result.returncode}")
            
    except subprocess.TimeoutExpired:
        results.add("--test 命令", False, "执行超时")
    except Exception as e:
        results.add("--test 命令", False, str(e))
    
    try:
        import subprocess
        
        result = subprocess.run(
            [sys.executable, "-m", "agents.tts_agent", "--voices", "--gender", "female"],
            capture_output=True,
            text=True,
            timeout=10,
            cwd=str(project_root),
        )
        
        if result.returncode == 0 and "Vivi" in result.stdout:
            results.add("--voices 命令", True, "音色列表输出正常")
        else:
            results.add("--voices 命令", False, f"输出异常")
            
    except subprocess.TimeoutExpired:
        results.add("--voices 命令", False, "执行超时")
    except Exception as e:
        results.add("--voices 命令", False, str(e))


async def test_llm_agents(results: TestResult):
    """测试 LLM Agent（带超时）"""
    print("\n🧪 测试 8: LLM Agent (可能需要较长时间)")
    print("-" * 40)
    
    try:
        from agents.tts_agent import DialogueAnalyzerAgent
        
        agent = DialogueAnalyzerAgent(verbose=False)
        
        # 检查 Agent 是否成功创建
        if agent._agent is not None:
            results.add("DialogueAnalyzerAgent 初始化", True, "Agent 创建成功")
        else:
            results.add("DialogueAnalyzerAgent 初始化", False, "Agent 为 None")
            return
            
    except Exception as e:
        results.add("DialogueAnalyzerAgent 初始化", False, str(e))
        return
    
    try:
        # 使用超时测试 analyze
        result = await asyncio.wait_for(
            agent.analyze("职场面试"),
            timeout=60.0
        )
        
        if result.get("success"):
            dialogue_list = result.get("dialogue_list", [])
            input_type = result.get("input_type")
            results.add("DialogueAnalyzerAgent.analyze", True, 
                       f"生成 {len(dialogue_list)} 条对话, 类型: {input_type}",
                       {"dialogue_count": len(dialogue_list), "input_type": input_type})
        else:
            results.add("DialogueAnalyzerAgent.analyze", False, result.get("error", "未知错误"))
            
    except asyncio.TimeoutError:
        results.add("DialogueAnalyzerAgent.analyze", False, "执行超时 (60s)")
    except Exception as e:
        results.add("DialogueAnalyzerAgent.analyze", False, str(e))
    
    try:
        from agents.tts_agent import VoiceMatcherAgent
        
        agent = VoiceMatcherAgent(verbose=False)
        
        if agent._agent is not None:
            results.add("VoiceMatcherAgent 初始化", True, "Agent 创建成功")
        else:
            results.add("VoiceMatcherAgent 初始化", False, "Agent 为 None")
            return
            
    except Exception as e:
        results.add("VoiceMatcherAgent 初始化", False, str(e))
        return
    
    try:
        dialogue_list = [
            {"index": 1, "character": "面试官", "character_desc": "严肃的中年男性", "text": "请介绍一下自己。"},
            {"index": 2, "character": "求职者", "character_desc": "紧张的年轻女性", "text": "好的，我叫小美..."},
        ]
        
        result = await asyncio.wait_for(
            agent.match(dialogue_list, generate_preview=False),
            timeout=60.0
        )
        
        if result.get("success"):
            voice_mapping = result.get("voice_mapping", [])
            results.add("VoiceMatcherAgent.match", True, 
                       f"匹配 {len(voice_mapping)} 个角色",
                       {"voice_mapping": voice_mapping})
        else:
            results.add("VoiceMatcherAgent.match", False, result.get("error", "未知错误"))
            
    except asyncio.TimeoutError:
        results.add("VoiceMatcherAgent.match", False, "执行超时 (60s)")
    except Exception as e:
        results.add("VoiceMatcherAgent.match", False, str(e))


async def main():
    """运行所有测试"""
    print("\n" + "="*60)
    print("🧪 TTS Agent 快速测试")
    print("="*60)
    
    results = TestResult()
    
    # 快速测试（不涉及 LLM）
    test_imports(results)
    test_data_models(results)
    test_voice_templates(results)
    test_pipeline_controller(results)
    test_tts_tools(results)
    test_state_machine(results)
    test_command_line(results)
    
    # LLM 测试（可选，带超时）
    print("\n" + "-"*60)
    print("是否运行 LLM Agent 测试？(可能需要 1-2 分钟)")
    print("跳过请直接按 Ctrl+C，或等待 5 秒自动运行")
    
    try:
        await asyncio.sleep(0.1)  # 直接运行
        await test_llm_agents(results)
    except KeyboardInterrupt:
        print("\n跳过 LLM 测试")
    
    # 汇总
    passed, failed = results.summary()
    
    # 生成报告
    report = results.generate_report()
    report_path = project_root / "TTS_AGENT_TEST_REPORT.md"
    with open(report_path, "w", encoding="utf-8") as f:
        f.write(report)
    
    print(f"\n📄 测试报告已保存到: {report_path}")
    
    return passed, failed


if __name__ == "__main__":
    asyncio.run(main())
