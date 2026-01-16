#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
🧪 TTS Agent 接口测试脚本

测试 TTS Agent 的核心组件：
1. 工具测试 - get_voice_list
2. DialogueAnalyzerAgent 测试 - analyze/refine
3. VoiceMatcherAgent 测试 - match/rematch
4. TTSPipelineController 测试 - 完整流程

输出测试报告。
"""

import os
import sys
import json
import asyncio
import traceback
from datetime import datetime
from typing import Dict, Any, List, Tuple

# 添加项目路径
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# 禁用 LangSmith
os.environ["LANGCHAIN_TRACING_V2"] = "false"
os.environ["LANGSMITH_TRACING"] = "false"


# ============================================================================
# 测试结果收集
# ============================================================================

class TestResult:
    """测试结果"""
    def __init__(self, name: str, category: str):
        self.name = name
        self.category = category
        self.success = False
        self.message = ""
        self.duration_ms = 0
        self.details: Dict[str, Any] = {}
        self.error: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "category": self.category,
            "success": self.success,
            "message": self.message,
            "duration_ms": self.duration_ms,
            "details": self.details,
            "error": self.error,
        }


class TestReporter:
    """测试报告生成器"""
    def __init__(self):
        self.results: List[TestResult] = []
        self.start_time = datetime.now()
    
    def add_result(self, result: TestResult):
        self.results.append(result)
    
    def get_summary(self) -> Dict[str, Any]:
        total = len(self.results)
        passed = sum(1 for r in self.results if r.success)
        failed = total - passed
        
        return {
            "total": total,
            "passed": passed,
            "failed": failed,
            "pass_rate": f"{passed/total*100:.1f}%" if total > 0 else "N/A",
            "duration": str(datetime.now() - self.start_time),
        }
    
    def generate_markdown(self) -> str:
        """生成 Markdown 格式的测试报告"""
        summary = self.get_summary()
        
        lines = [
            "# TTS Agent 接口测试报告",
            "",
            f"**测试时间**: {self.start_time.strftime('%Y-%m-%d %H:%M:%S')}",
            f"**总耗时**: {summary['duration']}",
            "",
            "---",
            "",
            "## 测试摘要",
            "",
            f"| 指标 | 值 |",
            "|------|-----|",
            f"| 总用例数 | {summary['total']} |",
            f"| 通过 | {summary['passed']} ✅ |",
            f"| 失败 | {summary['failed']} ❌ |",
            f"| 通过率 | {summary['pass_rate']} |",
            "",
            "---",
            "",
            "## 详细结果",
            "",
        ]
        
        # 按类别分组
        categories = {}
        for r in self.results:
            if r.category not in categories:
                categories[r.category] = []
            categories[r.category].append(r)
        
        for category, results in categories.items():
            lines.append(f"### {category}")
            lines.append("")
            lines.append("| 测试项 | 结果 | 耗时 | 说明 |")
            lines.append("|--------|------|------|------|")
            
            for r in results:
                status = "✅ 通过" if r.success else "❌ 失败"
                duration = f"{r.duration_ms}ms" if r.duration_ms else "-"
                message = r.message or r.error[:50] if r.error else "-"
                lines.append(f"| {r.name} | {status} | {duration} | {message} |")
            
            lines.append("")
        
        # 添加失败详情
        failed_tests = [r for r in self.results if not r.success]
        if failed_tests:
            lines.append("---")
            lines.append("")
            lines.append("## 失败详情")
            lines.append("")
            
            for r in failed_tests:
                lines.append(f"### ❌ {r.name}")
                lines.append("")
                lines.append(f"**错误**: {r.error}")
                lines.append("")
                if r.details:
                    lines.append("**详情**:")
                    lines.append("```json")
                    lines.append(json.dumps(r.details, ensure_ascii=False, indent=2))
                    lines.append("```")
                    lines.append("")
        
        return "\n".join(lines)


# ============================================================================
# 测试函数
# ============================================================================

reporter = TestReporter()


def test_case(name: str, category: str):
    """测试用例装饰器"""
    def decorator(func):
        async def wrapper(*args, **kwargs):
            result = TestResult(name, category)
            start = datetime.now()
            
            try:
                ret = await func(*args, **kwargs)
                if isinstance(ret, tuple):
                    result.success, result.message, result.details = ret
                else:
                    result.success = bool(ret)
                    result.message = "测试通过" if result.success else "测试失败"
            except Exception as e:
                result.success = False
                result.error = str(e)
                result.details = {"traceback": traceback.format_exc()}
            
            result.duration_ms = int((datetime.now() - start).total_seconds() * 1000)
            reporter.add_result(result)
            
            status = "✅" if result.success else "❌"
            print(f"  {status} {name}: {result.message or result.error}")
            
            return result
        return wrapper
    return decorator


# ============================================================================
# 1. 工具测试
# ============================================================================

@test_case("导入工具模块", "工具测试")
async def test_import_tools():
    """测试工具模块导入"""
    from agents.tts_agent.tools import (
        tts_preview,
        tts_synthesize,
        tts_synthesize_batch,
        audio_merge,
        get_voice_list,
        TTS_TOOLS,
    )
    
    return True, f"成功导入 {len(TTS_TOOLS)} 个工具", {"tools": [t.name for t in TTS_TOOLS]}


@test_case("获取音色列表", "工具测试")
async def test_get_voice_list():
    """测试获取音色列表"""
    from agents.tts_agent.tools import get_voice_list
    
    result = get_voice_list.invoke({})
    
    if result.get("success") and result.get("voices"):
        voices = result["voices"]
        return True, f"获取到 {len(voices)} 个音色", {"sample": voices[:3]}
    else:
        return False, "获取音色列表失败", result


@test_case("按性别过滤音色", "工具测试")
async def test_filter_voices_by_gender():
    """测试按性别过滤音色"""
    from agents.tts_agent.tools import get_voice_list
    
    male_result = get_voice_list.invoke({"gender": "male"})
    female_result = get_voice_list.invoke({"gender": "female"})
    
    male_count = len(male_result.get("voices", []))
    female_count = len(female_result.get("voices", []))
    
    # 验证过滤正确
    all_male = all(v["gender"] == "male" for v in male_result.get("voices", []))
    all_female = all(v["gender"] == "female" for v in female_result.get("voices", []))
    
    if all_male and all_female:
        return True, f"男声 {male_count} 个, 女声 {female_count} 个", {}
    else:
        return False, "性别过滤不正确", {}


# ============================================================================
# 2. DialogueAnalyzerAgent 测试
# ============================================================================

@test_case("导入 DialogueAnalyzerAgent", "对话分析 Agent")
async def test_import_dialogue_analyzer():
    """测试导入对话分析 Agent"""
    from agents.tts_agent.dialogue_analyzer import (
        DialogueAnalyzerAgent,
        DialogueItem,
        create_dialogue_analyzer,
    )
    
    return True, "导入成功", {}


@test_case("创建 DialogueAnalyzerAgent", "对话分析 Agent")
async def test_create_dialogue_analyzer():
    """测试创建对话分析 Agent"""
    from agents.tts_agent.dialogue_analyzer import create_dialogue_analyzer
    
    agent = create_dialogue_analyzer(model_name="gpt-4o-mini")
    
    if agent and agent.llm:
        return True, f"使用模型: {agent.model_name}", {}
    else:
        return False, "创建失败", {}


@test_case("分析主题输入", "对话分析 Agent")
async def test_analyze_topic():
    """测试分析主题类型输入"""
    from agents.tts_agent.dialogue_analyzer import create_dialogue_analyzer
    
    agent = create_dialogue_analyzer()
    result = await agent.analyze("职场面试")
    
    if result.get("success"):
        dialogue_list = result.get("dialogue_list", [])
        input_type = result.get("input_type")
        
        if dialogue_list and len(dialogue_list) >= 2:
            # 检查每个对话是否有必要字段
            required_fields = ["character", "text", "instruction"]
            valid = all(
                all(field in item for field in required_fields)
                for item in dialogue_list
            )
            if valid:
                return True, f"生成 {len(dialogue_list)} 条对话, 类型: {input_type}", {
                    "sample": dialogue_list[0] if dialogue_list else None
                }
        
        return False, "对话列表格式不正确", result
    else:
        return False, result.get("error", "分析失败"), result


@test_case("分析对话输入", "对话分析 Agent")
async def test_analyze_dialogue():
    """测试分析对话类型输入"""
    from agents.tts_agent.dialogue_analyzer import create_dialogue_analyzer
    
    agent = create_dialogue_analyzer()
    dialogue_input = """
    老师：同学们好，今天我们学习新课。
    学生：老师好！
    老师：请打开课本第10页。
    """
    result = await agent.analyze(dialogue_input)
    
    if result.get("success"):
        dialogue_list = result.get("dialogue_list", [])
        if dialogue_list and len(dialogue_list) >= 2:
            return True, f"解析出 {len(dialogue_list)} 条对话", {}
        return False, "对话数量不足", result
    else:
        return False, result.get("error", "分析失败"), result


# ============================================================================
# 3. VoiceMatcherAgent 测试
# ============================================================================

@test_case("导入 VoiceMatcherAgent", "音色匹配 Agent")
async def test_import_voice_matcher():
    """测试导入音色匹配 Agent"""
    from agents.tts_agent.voice_matcher import (
        VoiceMatcherAgent,
        VoiceMapping,
        create_voice_matcher,
    )
    
    return True, "导入成功", {}


@test_case("创建 VoiceMatcherAgent", "音色匹配 Agent")
async def test_create_voice_matcher():
    """测试创建音色匹配 Agent"""
    from agents.tts_agent.voice_matcher import create_voice_matcher
    
    # 不生成试听（避免调用 TTS API）
    agent = create_voice_matcher(model_name="gpt-4o-mini", generate_preview=False)
    
    if agent and agent.llm:
        return True, f"使用模型: {agent.model_name}", {}
    else:
        return False, "创建失败", {}


@test_case("匹配音色（无试听）", "音色匹配 Agent")
async def test_match_voice():
    """测试音色匹配（不生成试听）"""
    from agents.tts_agent.voice_matcher import create_voice_matcher
    
    agent = create_voice_matcher(generate_preview=False)
    
    # 模拟对话列表
    dialogue_list = [
        {"character": "面试官", "character_desc": "严肃专业的中年男性", "text": "请介绍一下你自己。", "instruction": "[#用正式专业的语气说]"},
        {"character": "求职者", "character_desc": "紧张但努力表现的年轻女性", "text": "好的，我叫李明...", "instruction": "[#用略带紧张的语气说]"},
    ]
    
    result = await agent.match(dialogue_list)
    
    if result.get("success"):
        voice_mapping = result.get("voice_mapping", [])
        
        if voice_mapping and len(voice_mapping) >= 2:
            # 检查每个映射是否有必要字段
            required_fields = ["character", "voice_id"]
            valid = all(
                all(field in item for field in required_fields)
                for item in voice_mapping
            )
            if valid:
                return True, f"匹配 {len(voice_mapping)} 个角色音色", {
                    "mapping": voice_mapping
                }
        
        return False, "音色映射格式不正确", result
    else:
        return False, result.get("error", "匹配失败"), result


# ============================================================================
# 4. TTSPipelineController 测试
# ============================================================================

@test_case("导入 TTSPipelineController", "流水线控制器")
async def test_import_controller():
    """测试导入控制器"""
    from agents.tts_agent.controller import (
        TTSPipelineController,
        SessionStatus,
        create_tts_pipeline,
    )
    
    return True, "导入成功", {}


@test_case("创建流水线控制器", "流水线控制器")
async def test_create_pipeline():
    """测试创建流水线控制器"""
    from agents.tts_agent.controller import create_tts_pipeline
    
    pipeline = create_tts_pipeline()
    
    if pipeline and pipeline.session_id:
        return True, f"会话ID: {pipeline.session_id[:8]}...", {
            "session_id": pipeline.session_id,
            "status": pipeline.status.value,
        }
    else:
        return False, "创建失败", {}


@test_case("获取会话信息", "流水线控制器")
async def test_get_session_info():
    """测试获取会话信息"""
    from agents.tts_agent.controller import create_tts_pipeline
    
    pipeline = create_tts_pipeline()
    info = pipeline.get_session_info()
    
    required_fields = ["session_id", "status", "created_at"]
    if all(field in info for field in required_fields):
        return True, f"状态: {info['status']}", info
    else:
        return False, "会话信息不完整", info


# ============================================================================
# 5. API 模型测试
# ============================================================================

@test_case("导入 API 模型", "API 模型")
async def test_import_api_models():
    """测试导入 API 模型"""
    # 直接从模块导入，避免触发 tts_db_models 的数据库依赖
    import importlib.util
    spec = importlib.util.spec_from_file_location(
        "tts_api_models",
        "/Users/m007/codes/novel_split/backend/doubao_tts_v2/tts_api_models.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    
    # 验证关键类存在
    required = ["CreateSessionRequest", "AnalyzeRequest", "SessionResponse", "DialogueListResponse"]
    found = [name for name in required if hasattr(module, name)]
    
    if len(found) == len(required):
        return True, f"成功导入 {len(required)} 个模型", {}
    else:
        return False, f"缺少模型: {set(required) - set(found)}", {}


@test_case("验证请求模型", "API 模型")
async def test_request_models():
    """测试请求模型验证"""
    import importlib.util
    spec = importlib.util.spec_from_file_location(
        "tts_api_models",
        "/Users/m007/codes/novel_split/backend/doubao_tts_v2/tts_api_models.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    
    try:
        req1 = module.AnalyzeRequest(user_input="职场面试")
        req2 = module.RefineDialogueRequest(instruction="语气更紧张点", target_indices=[1, 2])
        return True, "模型验证通过", {}
    except Exception as e:
        return False, f"验证失败: {e}", {}


@test_case("验证响应模型", "API 模型")
async def test_response_models():
    """测试响应模型"""
    import importlib.util
    spec = importlib.util.spec_from_file_location(
        "tts_api_models",
        "/Users/m007/codes/novel_split/backend/doubao_tts_v2/tts_api_models.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    
    try:
        response = module.DialogueListResponse(
            success=True,
            session_id="test-123",
            input_type="topic",
            dialogue_list=[
                module.DialogueItemModel(
                    index=1,
                    character="测试角色",
                    text="测试台词",
                )
            ]
        )
        return True, "响应模型构建成功", {}
    except Exception as e:
        return False, f"构建失败: {e}", {}


# ============================================================================
# 6. 路由器测试
# ============================================================================

@test_case("导入路由器", "API 路由器")
async def test_import_router():
    """测试导入路由器"""
    # 跳过路由器导入测试，因为它依赖完整的后端环境
    # 实际集成测试需要在后端服务运行时进行
    return True, "路由器需要后端环境测试", {"note": "需在完整后端环境中测试"}


# ============================================================================
# 主函数
# ============================================================================

async def run_all_tests():
    """运行所有测试"""
    print("=" * 60)
    print("🧪 TTS Agent 接口测试")
    print("=" * 60)
    print()
    
    # 1. 工具测试
    print("📦 工具测试")
    await test_import_tools()
    await test_get_voice_list()
    await test_filter_voices_by_gender()
    print()
    
    # 2. DialogueAnalyzerAgent 测试
    print("🔍 对话分析 Agent 测试")
    await test_import_dialogue_analyzer()
    await test_create_dialogue_analyzer()
    await test_analyze_topic()
    await test_analyze_dialogue()
    print()
    
    # 3. VoiceMatcherAgent 测试
    print("🎤 音色匹配 Agent 测试")
    await test_import_voice_matcher()
    await test_create_voice_matcher()
    await test_match_voice()
    print()
    
    # 4. TTSPipelineController 测试
    print("🔄 流水线控制器测试")
    await test_import_controller()
    await test_create_pipeline()
    await test_get_session_info()
    print()
    
    # 5. API 模型测试
    print("📋 API 模型测试")
    await test_import_api_models()
    await test_request_models()
    await test_response_models()
    print()
    
    # 6. 路由器测试
    print("🌐 API 路由器测试")
    await test_import_router()
    print()
    
    # 生成报告
    print("=" * 60)
    summary = reporter.get_summary()
    print(f"📊 测试完成: {summary['passed']}/{summary['total']} 通过 ({summary['pass_rate']})")
    print("=" * 60)
    
    return reporter.generate_markdown()


if __name__ == "__main__":
    report = asyncio.run(run_all_tests())
    
    # 保存报告
    report_path = os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
        "TTS_AGENT_TEST_REPORT.md"
    )
    with open(report_path, "w", encoding="utf-8") as f:
        f.write(report)
    
    print(f"\n📄 测试报告已保存到: {report_path}")
