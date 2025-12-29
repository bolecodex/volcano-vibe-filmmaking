from __future__ import annotations

from typing import Any, Dict, Optional

from core.config import LLMConfig, create_llm, get_llm_config
from core.state import ArtifactType, OutputManager
from .extractor import StyleAnchorExtractor
from core.domain import StyleAnchorState
from .prompts import AGENT_SYSTEM_PROMPT
from .tools import create_agent_tools


class StyleAnchorAgent:
    def __init__(
        self,
        output_manager: Optional[OutputManager] = None,
        work_dir: Optional[str] = None,
        model: Optional[str] = None,
        llm_config: Optional[LLMConfig] = None,
        verbose: bool = True,
    ):
        self.verbose = verbose

        if output_manager:
            self.output_manager = output_manager
        else:
            self.output_manager = OutputManager(work_dir)

        if llm_config:
            if model:
                llm_config.model = model
            self.llm = llm_config.create_llm()
        elif model:
            config = get_llm_config()
            config.model = model
            self.llm = config.create_llm()
        else:
            self.llm = create_llm()

        self.extractor = StyleAnchorExtractor(output_manager=self.output_manager)
        self.extractor.set_llm(self.llm)

        self.messages: list = []
        self._create_agent()

    def _log(self, message: str):
        if self.verbose:
            print(message)
        self.messages.append(message)

    def _create_agent(self):
        from deepagents import create_deep_agent
        from deepagents.backends import FilesystemBackend

        tools = create_agent_tools(self)
        backend = FilesystemBackend(root_dir=str(self.output_manager.root_dir))
        self.agent = create_deep_agent(
            model=self.llm,
            tools=tools,
            system_prompt=AGENT_SYSTEM_PROMPT,
            backend=backend,
        )

    def process(self) -> Dict[str, Any]:
        from langchain_core.messages import HumanMessage

        self._log("\n" + "=" * 60)
        self._log("🎨 整体风格提取 DeepAgent 启动")
        self._log("=" * 60)

        if not self.output_manager.is_initialized:
            return {"success": False, "error": "项目未初始化，请先使用 ChapterSplitterAgent 分割章节"}

        self.extractor.state = StyleAnchorState()
        self.messages = []

        task = """从章节中提取整体风格锚点。

执行步骤建议:
1. load_chapters 加载章节
2. extract_style_signals_sampled 抽样抽取风格线索
3. draft_style_anchor 生成锚点
4. validate_style_anchor 自检
5. fix_style_anchor 必要时修正
6. save_results 保存结果

开始处理。"""

        result = self.agent.invoke({"messages": [HumanMessage(content=task)]})

        return {
            "success": True,
            "state": self.extractor.state.to_dict(),
            "agent_response": result,
        }

    def process_quick(self, sample_strategy: str = "auto", max_samples: int = 3) -> Dict[str, Any]:
        self._log("\n" + "=" * 60)
        self._log("🎨 整体风格提取 - 快速模式（章节抽样）")
        self._log("=" * 60)

        if not self.output_manager.is_initialized:
            self._log("❌ 项目未初始化，请先使用 ChapterSplitterAgent 分割章节")
            return {"success": False, "error": "项目未初始化，请先使用 ChapterSplitterAgent 分割章节"}

        self.extractor.state = StyleAnchorState()
        self.messages = []

        try:
            self._log("\n📂 Step 1: 加载章节...")
            load_result = self.extractor.load_chapters_from_project()
            self._log(f"   ✅ 已加载 {load_result['chapter_count']} 个章节")

            self._log("\n🔎 Step 2: 抽样抽取风格线索...")
            signals_result = self.extractor.extract_style_signals_sampled(
                strategy=sample_strategy, max_samples=max_samples
            )
            if "error" in signals_result:
                return {"success": False, "error": signals_result["error"], "state": self.extractor.state.to_dict()}
            self._log(
                f"   ✅ 抽样章节 {signals_result.get('selected')} (成功 {signals_result.get('processed')}, 失败 {signals_result.get('failed')})"
            )

            self._log("\n🧩 Step 3: 生成风格锚点...")
            draft_result = self.extractor.draft_style_anchor()
            if "error" in draft_result:
                return {"success": False, "error": draft_result["error"], "state": self.extractor.state.to_dict()}
            self._log(f"   ✅ 候选锚点: {draft_result.get('anchor_line')}")

            self._log("\n🔍 Step 4: 自检与修正...")
            for i in range(3):
                v = self.extractor.validate_style_anchor()
                if v.get("pass"):
                    self._log("   ✅ 自检通过")
                    break
                self._log(f"   ⚠️ 未通过(第{i+1}次): {v.get('violations')}")
                self.extractor.fix_style_anchor()

            v_final = self.extractor.validate_style_anchor()

            self._log("\n💾 Step 5: 保存结果...")
            save_result = self.extractor.save_results(md_filename="整体风格.md")
            if "error" in save_result:
                return {"success": False, "error": save_result["error"], "state": self.extractor.state.to_dict()}

            self._log(f"   ✅ JSON: {save_result.get('output_file')}")
            self._log(f"   ✅ MD:  {save_result.get('output_md_file')}")

            return {
                "success": True,
                "output_file": save_result.get("output_file"),
                "output_md_file": save_result.get("output_md_file"),
                "validation": v_final,
                "state": self.extractor.state.to_dict(),
            }
        except Exception as e:
            self._log(f"\n❌ 处理失败: {str(e)}")
            return {"success": False, "error": str(e), "state": self.extractor.state.to_dict()}

    def process_from_worldbuilding(self) -> Dict[str, Any]:
        """
        基于世界观数据提取风格锚点（推荐模式）
        
        优势：
        - 利用已结构化的世界观数据，更准确
        - LLM 调用次数更少（1-4次 vs 4-7次）
        - 与世界观视觉指南保持一致
        """
        self._log("\n" + "=" * 60)
        self._log("🎨 整体风格提取 - 世界观模式（推荐）")
        self._log("=" * 60)

        if not self.output_manager.is_initialized:
            self._log("❌ 项目未初始化")
            return {"success": False, "error": "项目未初始化，请先使用 ChapterSplitterAgent 分割章节"}

        self.extractor.state = StyleAnchorState()
        self.messages = []

        try:
            self._log("\n🌍 Step 1: 加载世界观数据...")
            wb_result = self.extractor.load_worldbuilding_data()
            if not wb_result.get("success"):
                self._log(f"   ❌ {wb_result.get('error')}")
                self._log("   💡 提示: 请先运行 WorldbuildingAgent，或使用 process_quick() 章节抽样模式")
                return {"success": False, "error": wb_result.get("error"), "fallback": "process_quick"}
            self._log(f"   ✅ 小说类型: {wb_result.get('novel_type')}")
            self._log(f"   ✅ 地点: {wb_result.get('locations_count')} 个, 物品: {wb_result.get('artifacts_count')} 个")

            self._log("\n👥 Step 2: 加载角色视觉档案...")
            char_result = self.extractor.load_character_visuals()
            if char_result.get("success"):
                self._log(f"   ✅ 角色总数: {char_result.get('total_characters')}, 有视觉档案: {char_result.get('characters_with_visual')}")
            else:
                self._log(f"   ⚠️ 角色数据未找到（可选，不影响继续）")

            self._log("\n🧩 Step 3: 基于世界观合成风格锚点...")
            synth_result = self.extractor.synthesize_from_worldbuilding()
            if "error" in synth_result:
                return {"success": False, "error": synth_result["error"], "state": self.extractor.state.to_dict()}
            self._log(f"   ✅ 候选锚点: {synth_result.get('anchor_line')}")
            self._log(f"   📝 推理依据: {synth_result.get('reason', '未说明')}")

            self._log("\n🔍 Step 4: 自检与修正...")
            for i in range(3):
                v = self.extractor.validate_style_anchor()
                if v.get("pass"):
                    self._log("   ✅ 自检通过")
                    break
                self._log(f"   ⚠️ 未通过(第{i+1}次): {v.get('violations')}")
                self.extractor.fix_style_anchor()

            v_final = self.extractor.validate_style_anchor()

            self._log("\n💾 Step 5: 保存结果...")
            save_result = self.extractor.save_results(md_filename="整体风格.md")
            if "error" in save_result:
                return {"success": False, "error": save_result["error"], "state": self.extractor.state.to_dict()}

            self._log(f"   ✅ JSON: {save_result.get('output_file')}")
            self._log(f"   ✅ MD:  {save_result.get('output_md_file')}")

            return {
                "success": True,
                "mode": "worldbuilding",
                "output_file": save_result.get("output_file"),
                "output_md_file": save_result.get("output_md_file"),
                "validation": v_final,
                "worldbuilding_info": wb_result,
                "character_info": char_result,
                "state": self.extractor.state.to_dict(),
            }
        except Exception as e:
            self._log(f"\n❌ 处理失败: {str(e)}")
            return {"success": False, "error": str(e), "state": self.extractor.state.to_dict()}

    def process_auto(self) -> Dict[str, Any]:
        """
        自动选择最佳处理模式
        
        优先级：
        1. 如果有世界观数据 → 使用 process_from_worldbuilding
        2. 否则使用 process_quick（章节抽样）
        """
        self._log("\n" + "=" * 60)
        self._log("🎨 整体风格提取 - 自动模式")
        self._log("=" * 60)

        if not self.output_manager.is_initialized:
            return {"success": False, "error": "项目未初始化"}

        # 检查依赖
        deps = self.extractor.check_dependencies()
        self._log(f"\n📋 依赖检查:")
        self._log(f"   世界观数据: {'✅ 存在' if deps['worldbuilding_exist'] else '❌ 不存在'}")
        self._log(f"   角色数据: {'✅ 存在' if deps['characters_exist'] else '❌ 不存在'}")
        self._log(f"   章节文件: {'✅ 存在' if deps['chapters_exist'] else '❌ 不存在'}")
        self._log(f"   推荐模式: {deps['recommended_mode']}")

        if deps["recommended_mode"] == "worldbuilding":
            self._log("\n🚀 选择: 世界观模式")
            return self.process_from_worldbuilding()
        elif deps["chapters_exist"]:
            self._log("\n🚀 选择: 章节抽样模式")
            return self.process_quick()
        else:
            return {"success": False, "error": deps.get("recommendation", "无法处理")}
