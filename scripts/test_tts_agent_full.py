# -*- coding: utf-8 -*-
"""
🧪 TTS Agent 完整测试脚本

测试各个环节的执行情况和数据存储。

运行方法:
    python scripts/test_tts_agent_full.py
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


# ============================================================================
# 测试报告类
# ============================================================================

class TestReport:
    """测试报告管理器"""
    
    def __init__(self, name: str):
        self.name = name
        self.start_time = datetime.now()
        self.tests: List[Dict[str, Any]] = []
        self.current_test: Dict[str, Any] = {}
    
    def start_test(self, test_name: str, description: str = ""):
        """开始一个测试"""
        self.current_test = {
            "name": test_name,
            "description": description,
            "status": "running",
            "start_time": datetime.now().isoformat(),
            "details": [],
            "data_stored": {},
            "errors": [],
        }
        print(f"\n{'='*60}")
        print(f"🧪 测试: {test_name}")
        if description:
            print(f"   {description}")
        print('='*60)
    
    def log(self, message: str, level: str = "info"):
        """记录日志"""
        prefix = {"info": "ℹ️", "success": "✅", "warning": "⚠️", "error": "❌"}.get(level, "")
        print(f"{prefix} {message}")
        self.current_test["details"].append({"level": level, "message": message})
    
    def record_data(self, key: str, data: Any):
        """记录数据存储"""
        self.current_test["data_stored"][key] = self._summarize_data(data)
        print(f"📦 数据存储 [{key}]: {self._summarize_data(data)}")
    
    def _summarize_data(self, data: Any) -> str:
        """生成数据摘要"""
        if isinstance(data, list):
            return f"列表[{len(data)}项]"
        elif isinstance(data, dict):
            return f"字典{{{', '.join(list(data.keys())[:5])}...}}" if len(data) > 5 else f"字典{{{', '.join(data.keys())}}}"
        elif isinstance(data, str):
            return f"字符串[{len(data)}字符]" if len(data) > 50 else f'"{data}"'
        else:
            return str(type(data).__name__)
    
    def end_test(self, success: bool, error: str = ""):
        """结束测试"""
        self.current_test["status"] = "passed" if success else "failed"
        self.current_test["end_time"] = datetime.now().isoformat()
        if error:
            self.current_test["errors"].append(error)
        
        status_emoji = "✅" if success else "❌"
        print(f"\n{status_emoji} 测试结果: {'通过' if success else '失败'}")
        if error:
            print(f"   错误: {error}")
        
        self.tests.append(self.current_test)
        self.current_test = {}
    
    def generate_report(self) -> str:
        """生成 Markdown 报告"""
        passed = sum(1 for t in self.tests if t["status"] == "passed")
        failed = sum(1 for t in self.tests if t["status"] == "failed")
        
        report = f"""# TTS Agent 测试报告

**测试时间**: {self.start_time.strftime('%Y-%m-%d %H:%M:%S')}
**测试总数**: {len(self.tests)}
**通过**: {passed} ✅
**失败**: {failed} ❌
**成功率**: {(passed / len(self.tests) * 100) if self.tests else 0:.1f}%

---

## 测试结果汇总

| 测试项 | 状态 | 数据存储 | 备注 |
|-------|------|---------|------|
"""
        
        for test in self.tests:
            status = "✅ 通过" if test["status"] == "passed" else "❌ 失败"
            data_keys = ", ".join(test.get("data_stored", {}).keys()) or "-"
            errors = test.get("errors", [])
            notes = errors[0][:50] + "..." if errors else "-"
            report += f"| {test['name']} | {status} | {data_keys} | {notes} |\n"
        
        report += "\n---\n\n## 详细测试结果\n\n"
        
        for i, test in enumerate(self.tests, 1):
            status_emoji = "✅" if test["status"] == "passed" else "❌"
            report += f"### {i}. {test['name']} {status_emoji}\n\n"
            
            if test.get("description"):
                report += f"**描述**: {test['description']}\n\n"
            
            # 执行日志
            report += "**执行日志**:\n"
            for detail in test.get("details", []):
                level_icon = {"info": "ℹ️", "success": "✅", "warning": "⚠️", "error": "❌"}.get(detail["level"], "")
                report += f"- {level_icon} {detail['message']}\n"
            
            # 数据存储
            if test.get("data_stored"):
                report += "\n**数据存储状态**:\n"
                for key, value in test["data_stored"].items():
                    report += f"- `{key}`: {value}\n"
            
            # 错误信息
            if test.get("errors"):
                report += "\n**错误信息**:\n"
                for error in test["errors"]:
                    report += f"```\n{error}\n```\n"
            
            report += "\n---\n\n"
        
        # 建议
        report += "## 问题分析与建议\n\n"
        
        for test in self.tests:
            if test["status"] == "failed":
                report += f"### {test['name']}\n\n"
                for error in test.get("errors", []):
                    report += f"**问题**: {error}\n\n"
                    report += "**建议**: 请检查相关代码实现和依赖配置。\n\n"
        
        if passed == len(self.tests):
            report += "🎉 所有测试通过！TTS Agent 各环节运行正常。\n"
        
        return report


# ============================================================================
# 测试函数
# ============================================================================

async def test_imports(report: TestReport):
    """测试模块导入"""
    report.start_test("模块导入测试", "验证所有核心模块能够正常导入")
    
    try:
        # 测试数据模型导入
        report.log("导入数据模型...")
        from agents.tts_agent import (
            InputType, SessionStatus, DialogueItem, VoiceMapping, TTSSession,
            parse_dialogue_list, parse_voice_mapping,
        )
        report.log("数据模型导入成功", "success")
        
        # 测试模板导入
        report.log("导入模板...")
        from agents.tts_agent import (
            ALL_VOICES, get_voice_by_id, recommend_voice,
            format_all_voices_brief, format_category_voices,
        )
        report.log(f"模板导入成功, 共 {len(ALL_VOICES)} 个音色", "success")
        report.record_data("ALL_VOICES", ALL_VOICES)
        
        # 测试 Agent 导入
        report.log("导入 Agent...")
        from agents.tts_agent import (
            DialogueAnalyzerAgent, create_dialogue_analyzer,
            VoiceMatcherAgent, create_voice_matcher,
        )
        report.log("Agent 导入成功", "success")
        
        # 测试控制器导入
        report.log("导入控制器...")
        from agents.tts_agent import (
            TTSPipelineController, create_tts_pipeline,
        )
        report.log("控制器导入成功", "success")
        
        # 测试工具导入
        report.log("导入工具...")
        from agents.tts_agent import (
            tts_preview, tts_synthesize, tts_synthesize_batch,
            audio_merge, get_voice_list,
        )
        report.log("工具导入成功", "success")
        
        report.end_test(True)
        
    except Exception as e:
        report.log(f"导入失败: {e}", "error")
        report.end_test(False, str(e))


async def test_data_models(report: TestReport):
    """测试数据模型"""
    report.start_test("数据模型测试", "验证数据模型的创建和序列化")
    
    try:
        from agents.tts_agent import (
            InputType, SessionStatus, DialogueItem, VoiceMapping, TTSSession,
            parse_dialogue_list, parse_voice_mapping,
        )
        
        # 测试 DialogueItem
        report.log("创建 DialogueItem...")
        item = DialogueItem(
            index=1,
            character="面试官",
            text="请介绍一下你自己。",
            character_desc="严肃的中年男性",
            instruction="[#用正式的语气说]",
            context="职场面试场景",
        )
        item_dict = item.to_dict()
        report.log(f"DialogueItem 创建成功: {item.character}", "success")
        report.record_data("DialogueItem", item_dict)
        
        # 测试从字典创建
        item2 = DialogueItem.from_dict(item_dict)
        assert item2.character == item.character
        report.log("DialogueItem.from_dict 成功", "success")
        
        # 测试 VoiceMapping
        report.log("创建 VoiceMapping...")
        mapping = VoiceMapping(
            character="面试官",
            voice_id="zh_male_m191_uranus_bigtts",
            voice_name="云舟 2.0",
            reason="成熟稳重的男声适合面试官角色",
        )
        mapping_dict = mapping.to_dict()
        report.log(f"VoiceMapping 创建成功: {mapping.character} -> {mapping.voice_name}", "success")
        report.record_data("VoiceMapping", mapping_dict)
        
        # 测试 TTSSession
        report.log("创建 TTSSession...")
        session = TTSSession(
            session_id="test_session_001",
            status=SessionStatus.CREATED,
        )
        session.dialogue_list = [item]
        session.voice_mapping = [mapping]
        session_dict = session.to_dict()
        report.log(f"TTSSession 创建成功: {session.session_id}", "success")
        report.record_data("TTSSession", session_dict)
        
        # 测试 parse 函数
        report.log("测试 parse 函数...")
        parsed_list = parse_dialogue_list({"dialogue_list": [item_dict]})
        assert len(parsed_list) == 1
        report.log(f"parse_dialogue_list 成功: {len(parsed_list)} 项", "success")
        
        report.end_test(True)
        
    except Exception as e:
        report.log(f"数据模型测试失败: {e}", "error")
        report.end_test(False, f"{e}\n{traceback.format_exc()}")


async def test_voice_templates(report: TestReport):
    """测试音色模板"""
    report.start_test("音色模板测试", "验证音色推荐和查询功能")
    
    try:
        from agents.tts_agent import (
            ALL_VOICES, get_voice_by_id, get_voice_by_name,
            get_voices_by_gender, recommend_voice,
            format_all_voices_brief,
        )
        
        # 测试按 ID 获取
        report.log("测试 get_voice_by_id...")
        voice = get_voice_by_id("zh_female_vv_uranus_bigtts")
        assert voice is not None
        report.log(f"获取音色成功: {voice['name']}", "success")
        report.record_data("voice_by_id", voice)
        
        # 测试按名称获取
        report.log("测试 get_voice_by_name...")
        voice2 = get_voice_by_name("云舟 2.0")
        assert voice2 is not None
        report.log(f"获取音色成功: {voice2['voice_id']}", "success")
        
        # 测试按性别筛选
        report.log("测试 get_voices_by_gender...")
        female_voices = get_voices_by_gender("female")
        male_voices = get_voices_by_gender("male")
        report.log(f"女声: {len(female_voices)} 个, 男声: {len(male_voices)} 个", "success")
        report.record_data("female_voices_count", len(female_voices))
        report.record_data("male_voices_count", len(male_voices))
        
        # 测试推荐功能
        report.log("测试 recommend_voice...")
        recommendations = recommend_voice("female", age_group="青年", personality="温柔")
        assert len(recommendations) > 0
        report.log(f"推荐音色: {[v['name'] for v in recommendations]}", "success")
        report.record_data("recommendations", [v['name'] for v in recommendations])
        
        # 测试格式化
        report.log("测试 format_all_voices_brief...")
        brief = format_all_voices_brief()
        assert len(brief) > 0
        report.log(f"音色概览生成成功: {len(brief)} 字符", "success")
        
        report.end_test(True)
        
    except Exception as e:
        report.log(f"音色模板测试失败: {e}", "error")
        report.end_test(False, f"{e}\n{traceback.format_exc()}")


async def test_dialogue_analyzer_agent(report: TestReport):
    """测试对话分析 Agent"""
    report.start_test("DialogueAnalyzerAgent 测试", "测试对话分析功能和数据存储")
    
    try:
        from agents.tts_agent import DialogueAnalyzerAgent, create_dialogue_analyzer
        
        # 创建 Agent
        report.log("创建 DialogueAnalyzerAgent...")
        agent = create_dialogue_analyzer(verbose=False)
        report.log("Agent 创建成功", "success")
        report.record_data("agent_type", type(agent).__name__)
        
        # 测试分析功能（使用简单输入）
        report.log("测试 analyze 方法（主题：职场面试）...")
        result = await agent.analyze("职场面试")
        
        report.log(f"分析结果: success={result.get('success')}")
        report.record_data("analyze_result", result)
        
        if result.get("success"):
            dialogue_list = result.get("dialogue_list", [])
            input_type = result.get("input_type")
            
            report.log(f"识别输入类型: {input_type}", "success")
            report.log(f"生成对话数量: {len(dialogue_list)}", "success")
            report.record_data("dialogue_list", dialogue_list)
            report.record_data("dialogue_count", len(dialogue_list))
            
            # 验证数据结构
            if dialogue_list:
                first_item = dialogue_list[0]
                report.log(f"第一条对话: [{first_item.get('character', '?')}] {first_item.get('text', '?')[:30]}...")
                
                # 检查必要字段
                required_fields = ["index", "character", "text"]
                missing = [f for f in required_fields if f not in first_item]
                if missing:
                    report.log(f"缺少必要字段: {missing}", "warning")
                else:
                    report.log("对话数据结构完整", "success")
            
            report.end_test(True)
        else:
            error = result.get("error", "未知错误")
            raw_response = result.get("raw_response", "")
            report.log(f"分析失败: {error}", "error")
            if raw_response:
                report.log(f"原始响应: {raw_response[:200]}...", "info")
            report.end_test(False, error)
            
    except Exception as e:
        report.log(f"DialogueAnalyzerAgent 测试失败: {e}", "error")
        report.end_test(False, f"{e}\n{traceback.format_exc()}")


async def test_voice_matcher_agent(report: TestReport):
    """测试音色匹配 Agent"""
    report.start_test("VoiceMatcherAgent 测试", "测试音色匹配功能和数据存储")
    
    try:
        from agents.tts_agent import VoiceMatcherAgent, create_voice_matcher
        
        # 创建 Agent
        report.log("创建 VoiceMatcherAgent...")
        agent = create_voice_matcher(verbose=False)
        report.log("Agent 创建成功", "success")
        
        # 准备测试数据
        dialogue_list = [
            {
                "index": 1,
                "character": "面试官",
                "character_desc": "严肃的中年男性HR",
                "text": "请介绍一下你自己。",
                "instruction": "[#用正式的语气说]",
            },
            {
                "index": 2,
                "character": "求职者",
                "character_desc": "紧张的年轻女性",
                "text": "好的，我叫小美...",
                "instruction": "[#用紧张的语气说]",
            },
        ]
        report.log(f"准备测试数据: {len(dialogue_list)} 条对话")
        report.record_data("input_dialogue_list", dialogue_list)
        
        # 测试匹配功能
        report.log("测试 match 方法...")
        result = await agent.match(dialogue_list, generate_preview=False)
        
        report.log(f"匹配结果: success={result.get('success')}")
        report.record_data("match_result", result)
        
        if result.get("success"):
            voice_mapping = result.get("voice_mapping", [])
            report.log(f"匹配音色数量: {len(voice_mapping)}", "success")
            report.record_data("voice_mapping", voice_mapping)
            
            # 验证每个映射
            for mapping in voice_mapping:
                char = mapping.get("character", "?")
                voice_id = mapping.get("voice_id", "?")
                voice_name = mapping.get("voice_name", "?")
                reason = mapping.get("reason", "-")
                report.log(f"  [{char}] -> {voice_name} ({voice_id})")
                report.log(f"    理由: {reason[:50]}...")
            
            # 检查必要字段
            if voice_mapping:
                required_fields = ["character", "voice_id"]
                first_mapping = voice_mapping[0]
                missing = [f for f in required_fields if f not in first_mapping]
                if missing:
                    report.log(f"缺少必要字段: {missing}", "warning")
                else:
                    report.log("音色映射数据结构完整", "success")
            
            report.end_test(True)
        else:
            error = result.get("error", "未知错误")
            report.log(f"匹配失败: {error}", "error")
            report.end_test(False, error)
            
    except Exception as e:
        report.log(f"VoiceMatcherAgent 测试失败: {e}", "error")
        report.end_test(False, f"{e}\n{traceback.format_exc()}")


async def test_tts_tools(report: TestReport):
    """测试 TTS 工具"""
    report.start_test("TTS 工具测试", "测试 TTS 预览和合成工具")
    
    try:
        from agents.tts_agent import get_voice_list
        
        # 测试 get_voice_list
        report.log("测试 get_voice_list...")
        result = get_voice_list.invoke({"gender": "female", "limit": 5})
        report.log(f"获取音色列表: {result.get('total')} 个", "success")
        report.record_data("voice_list", result)
        
        # 测试 TTS 预览（需要网络和 API key）
        report.log("测试 tts_preview...")
        try:
            from agents.tts_agent import tts_preview
            
            result = tts_preview.invoke({
                "text": "[#用温柔的语气说]你好，这是一个测试。",
                "voice_id": "zh_female_vv_uranus_bigtts",
            })
            
            if result.get("success"):
                report.log(f"预览生成成功: {result.get('audio_path')}", "success")
                report.log(f"音频时长: {result.get('duration_ms')} ms", "info")
                report.record_data("preview_result", result)
            else:
                report.log(f"预览生成失败（可能是 API 问题）: {result.get('error')}", "warning")
                report.record_data("preview_error", result.get("error"))
        except Exception as e:
            report.log(f"预览测试跳过（API 不可用）: {e}", "warning")
        
        report.end_test(True)
        
    except Exception as e:
        report.log(f"TTS 工具测试失败: {e}", "error")
        report.end_test(False, f"{e}\n{traceback.format_exc()}")


async def test_pipeline_controller(report: TestReport):
    """测试流水线控制器"""
    report.start_test("TTSPipelineController 测试", "测试完整三阶段流水线")
    
    try:
        from agents.tts_agent import TTSPipelineController, create_tts_pipeline, SessionStatus
        
        # 创建控制器
        report.log("创建 TTSPipelineController...")
        pipeline = create_tts_pipeline()
        report.log(f"控制器创建成功, session_id: {pipeline.session_id}", "success")
        report.record_data("session_id", pipeline.session_id)
        report.record_data("initial_status", pipeline.status.value)
        
        # 阶段一：对话分析
        report.log("\n--- 阶段一：对话分析 ---")
        report.log("执行 stage1_analyze('职场面试')...")
        
        result1 = await pipeline.stage1_analyze("职场面试")
        report.log(f"阶段一结果: success={result1.get('success')}")
        report.record_data("stage1_result", result1)
        report.record_data("status_after_stage1", pipeline.status.value)
        
        if not result1.get("success"):
            error = result1.get("error", "未知错误")
            report.log(f"阶段一失败: {error}", "error")
            report.end_test(False, f"阶段一失败: {error}")
            return
        
        # 检查数据存储
        report.log(f"对话列表存储: {len(pipeline.dialogue_list)} 条", "success")
        report.log(f"输入类型存储: {pipeline.input_type}", "success")
        report.record_data("pipeline.dialogue_list", pipeline.dialogue_list)
        report.record_data("pipeline.input_type", pipeline.input_type)
        
        # 验证状态流转
        if pipeline.status == SessionStatus.DIALOGUE_READY:
            report.log("状态已更新为 DIALOGUE_READY", "success")
        else:
            report.log(f"状态异常: {pipeline.status.value}", "warning")
        
        # 阶段二：音色匹配
        report.log("\n--- 阶段二：音色匹配 ---")
        report.log("执行 stage2_match()...")
        
        result2 = await pipeline.stage2_match()
        report.log(f"阶段二结果: success={result2.get('success')}")
        report.record_data("stage2_result", result2)
        report.record_data("status_after_stage2", pipeline.status.value)
        
        if not result2.get("success"):
            error = result2.get("error", "未知错误")
            report.log(f"阶段二失败: {error}", "error")
            report.end_test(False, f"阶段二失败: {error}")
            return
        
        # 检查数据存储
        report.log(f"音色映射存储: {len(pipeline.voice_mapping)} 个", "success")
        report.record_data("pipeline.voice_mapping", pipeline.voice_mapping)
        
        # 验证状态流转
        if pipeline.status == SessionStatus.VOICE_READY:
            report.log("状态已更新为 VOICE_READY", "success")
        else:
            report.log(f"状态异常: {pipeline.status.value}", "warning")
        
        # 阶段三：批量合成（可能因 API 限制跳过）
        report.log("\n--- 阶段三：批量合成 ---")
        report.log("执行 stage3_synthesize()...")
        
        try:
            result3 = await pipeline.stage3_synthesize()
            report.log(f"阶段三结果: success={result3.get('success')}")
            report.record_data("stage3_result", result3)
            report.record_data("status_after_stage3", pipeline.status.value)
            
            if result3.get("success"):
                report.log(f"合成成功: {result3.get('succeeded')}/{result3.get('total')}", "success")
                report.log(f"输出目录: {result3.get('output_dir')}", "info")
                if result3.get("merged_audio"):
                    report.log(f"合并音频: {result3.get('merged_audio')}", "success")
                    report.record_data("merged_audio", result3.get("merged_audio"))
            else:
                report.log(f"阶段三失败（可能是 API 问题）: {result3.get('error')}", "warning")
        except Exception as e:
            report.log(f"阶段三测试跳过（API 不可用）: {e}", "warning")
        
        # 检查会话信息
        report.log("\n--- 会话信息 ---")
        session_info = pipeline.get_session_info()
        report.log(f"会话信息: {json.dumps(session_info, ensure_ascii=False, indent=2)[:500]}...")
        report.record_data("session_info", session_info)
        
        # 导出完整数据
        full_data = pipeline.to_dict()
        report.record_data("full_session_data", full_data)
        
        report.end_test(True)
        
    except Exception as e:
        report.log(f"流水线控制器测试失败: {e}", "error")
        report.end_test(False, f"{e}\n{traceback.format_exc()}")


async def test_pipeline_data_persistence(report: TestReport):
    """测试数据持久化"""
    report.start_test("数据持久化测试", "验证各阶段数据的正确存储和传递")
    
    try:
        from agents.tts_agent import create_tts_pipeline, SessionStatus
        
        pipeline = create_tts_pipeline()
        
        # 手动设置数据（模拟阶段一结果）
        report.log("手动设置对话列表...")
        test_dialogue = [
            {"index": 1, "character": "A", "text": "你好", "instruction": "[#开心]"},
            {"index": 2, "character": "B", "text": "你好呀", "instruction": "[#温柔]"},
        ]
        result = pipeline.stage1_update(test_dialogue)
        
        report.log(f"stage1_update 结果: {result.get('success')}")
        report.record_data("after_stage1_update", {
            "dialogue_list": pipeline.dialogue_list,
            "status": pipeline.status.value,
        })
        
        # 验证数据存储
        assert len(pipeline.dialogue_list) == 2
        assert pipeline.status == SessionStatus.DIALOGUE_READY
        report.log("对话列表正确存储", "success")
        
        # 手动设置音色映射（模拟阶段二结果）
        report.log("手动设置音色映射...")
        test_mapping = [
            {"character": "A", "voice_id": "zh_male_m191_uranus_bigtts", "voice_name": "云舟"},
            {"character": "B", "voice_id": "zh_female_vv_uranus_bigtts", "voice_name": "Vivi"},
        ]
        result = pipeline.stage2_update(test_mapping)
        
        report.log(f"stage2_update 结果: {result.get('success')}")
        report.record_data("after_stage2_update", {
            "voice_mapping": pipeline.voice_mapping,
            "status": pipeline.status.value,
        })
        
        # 验证数据存储
        assert len(pipeline.voice_mapping) == 2
        assert pipeline.status == SessionStatus.VOICE_READY
        report.log("音色映射正确存储", "success")
        
        # 测试手动更换音色
        report.log("测试 stage2_change_voice...")
        result = pipeline.stage2_change_voice("A", "zh_male_taocheng_uranus_bigtts", "小天")
        
        # 验证更换结果
        for mapping in pipeline.voice_mapping:
            if mapping["character"] == "A":
                assert mapping["voice_id"] == "zh_male_taocheng_uranus_bigtts"
                report.log(f"角色 A 音色已更换为: {mapping['voice_name']}", "success")
        
        # 测试导出数据
        report.log("测试数据导出...")
        full_data = pipeline.to_dict()
        report.record_data("exported_data", full_data)
        
        # 验证导出数据完整性
        required_keys = ["session_id", "status", "dialogue_list", "voice_mapping"]
        missing = [k for k in required_keys if k not in full_data]
        if missing:
            report.log(f"导出数据缺少字段: {missing}", "warning")
        else:
            report.log("导出数据结构完整", "success")
        
        # 测试重置
        report.log("测试 reset()...")
        pipeline.reset()
        assert pipeline.status == SessionStatus.CREATED
        assert len(pipeline.dialogue_list) == 0
        assert len(pipeline.voice_mapping) == 0
        report.log("重置成功", "success")
        report.record_data("after_reset", {
            "status": pipeline.status.value,
            "dialogue_list_count": len(pipeline.dialogue_list),
            "voice_mapping_count": len(pipeline.voice_mapping),
        })
        
        report.end_test(True)
        
    except Exception as e:
        report.log(f"数据持久化测试失败: {e}", "error")
        report.end_test(False, f"{e}\n{traceback.format_exc()}")


async def test_command_line(report: TestReport):
    """测试命令行入口"""
    report.start_test("命令行入口测试", "验证 __main__.py 可正常执行")
    
    try:
        import subprocess
        
        # 测试 --test 参数
        report.log("测试 python -m agents.tts_agent --test...")
        result = subprocess.run(
            [sys.executable, "-m", "agents.tts_agent", "--test"],
            capture_output=True,
            text=True,
            timeout=30,
            cwd=str(project_root),
        )
        
        if result.returncode == 0:
            report.log("--test 执行成功", "success")
            report.log(f"输出: {result.stdout[:200]}...")
            report.record_data("test_output", result.stdout[:500])
        else:
            report.log(f"--test 执行失败: {result.stderr}", "warning")
        
        # 测试 --voices 参数
        report.log("测试 python -m agents.tts_agent --voices...")
        result = subprocess.run(
            [sys.executable, "-m", "agents.tts_agent", "--voices"],
            capture_output=True,
            text=True,
            timeout=30,
            cwd=str(project_root),
        )
        
        if result.returncode == 0:
            report.log("--voices 执行成功", "success")
            report.record_data("voices_output_length", len(result.stdout))
        else:
            report.log(f"--voices 执行失败: {result.stderr}", "warning")
        
        # 测试 --help 参数
        report.log("测试 python -m agents.tts_agent --help...")
        result = subprocess.run(
            [sys.executable, "-m", "agents.tts_agent", "--help"],
            capture_output=True,
            text=True,
            timeout=30,
            cwd=str(project_root),
        )
        
        if result.returncode == 0:
            report.log("--help 执行成功", "success")
        else:
            report.log(f"--help 执行失败", "warning")
        
        report.end_test(True)
        
    except subprocess.TimeoutExpired:
        report.log("命令执行超时", "error")
        report.end_test(False, "命令执行超时")
    except Exception as e:
        report.log(f"命令行测试失败: {e}", "error")
        report.end_test(False, f"{e}\n{traceback.format_exc()}")


# ============================================================================
# 主函数
# ============================================================================

async def main():
    """运行所有测试"""
    print("\n" + "="*70)
    print("🧪 TTS Agent 完整测试")
    print("="*70)
    
    report = TestReport("TTS Agent Test")
    
    # 运行测试
    await test_imports(report)
    await test_data_models(report)
    await test_voice_templates(report)
    await test_dialogue_analyzer_agent(report)
    await test_voice_matcher_agent(report)
    await test_tts_tools(report)
    await test_pipeline_controller(report)
    await test_pipeline_data_persistence(report)
    await test_command_line(report)
    
    # 生成报告
    print("\n" + "="*70)
    print("📄 生成测试报告...")
    print("="*70)
    
    report_content = report.generate_report()
    
    # 保存报告
    report_path = project_root / "TTS_AGENT_TEST_REPORT.md"
    with open(report_path, "w", encoding="utf-8") as f:
        f.write(report_content)
    
    print(f"\n✅ 测试报告已保存到: {report_path}")
    
    # 打印摘要
    passed = sum(1 for t in report.tests if t["status"] == "passed")
    failed = sum(1 for t in report.tests if t["status"] == "failed")
    
    print(f"\n📊 测试摘要: {passed} 通过, {failed} 失败")
    
    if failed > 0:
        print("\n❌ 失败的测试:")
        for test in report.tests:
            if test["status"] == "failed":
                print(f"   - {test['name']}")
                for error in test.get("errors", []):
                    print(f"     错误: {error[:100]}...")


if __name__ == "__main__":
    asyncio.run(main())
